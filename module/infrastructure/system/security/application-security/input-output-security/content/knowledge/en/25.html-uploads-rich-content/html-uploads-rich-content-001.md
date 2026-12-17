# Distinguishing Plain Text from User-Authored HTML

Plain text and user-authored HTML are two data types with different contracts. Plain text is content meant to be displayed verbatim; characters such as `<`, `>`, `&`, or quotation marks remain just characters. User-authored HTML is a structured document or fragment; the tags, attributes, and URLs inside it can modify the DOM, load resources, or produce behavior in the browser.

If an application mistakes text for HTML, normal content may be parsed unintentionally. If an application mistakes allowed HTML for text, formatting functionality is lost. More importantly, if an application treats all user-submitted HTML as trusted, stored content can become stored XSS when displayed to others.

In controlling untrusted data, explicitly declare the content type at the API and storage layers, store data according to its semantics, and choose the corresponding rendering method. Text should go through text APIs or output encoding; rich HTML must go through an allowlist-based sanitizer and only be inserted into a designated HTML fragment sink.

## 1. Two Content Types, Two Contracts

| Property | Plain Text | User-Authored HTML |
|---|---|---|
| Meaning | Character string meant to be displayed verbatim | Structured markup consisting of elements, attributes, and text nodes |
| Examples | Names, titles, plain comments, reference codes | Articles with paragraphs, lists, links, or formatting |
| `<` and `>` characters | Display characters | May open/close tags |
| Storage | String according to business semantics | Rich content source or sanitized result with policy metadata |
| Rendering | `textContent`, text node, or template auto-escaping | Parser-based sanitizer followed by an HTML fragment sink |
| Primary risks | Incorrect encoding, truncated data, or broken display | XSS, malicious URLs, CSS injection, and embedded content |

Plain text is not HTML that is missing a sanitization step. It is a different data type. A string containing `<strong>Hello</strong>` can still be just text if the user entered it into a note field or display name.

Similarly, syntactically valid HTML is not safe by default. A fragment may parse cleanly into a DOM yet contain out-of-policy links, event attributes, or disallowed embedded content. The sanitizer must enforce the product policy before the fragment is rendered.

## 2. Declare the Content Type Explicitly

Do not guess the content type by checking whether a string starts with `<`, contains tags, or looks like HTML. This guesswork is unreliable: text may contain code/markup examples, while rich HTML may start with whitespace, comments, or another structure.

Let the API and model express the intent. For example, an article system can use two separate fields:

~~~json
{
  "title": "User Guide",
  "bodyFormat": "html",
  "body": "<p>Read the <strong>guide</strong> before getting started.</p>"
}
~~~

`bodyFormat` must be a server-allowed enum, such as `plain_text` or `html`. Do not let the client send an arbitrary MIME type and ask the server to render according to that type. If an endpoint only supports text, lock the contract to text; if it supports rich HTML, validate the format and feature permissions.

Another design is to separate endpoints or fields: `commentText` is always text, and `articleHtml` is always rich HTML. This clarifies how each place handles the data and reduces the risk of a field being rendered through an inappropriate sink.

Format validation example:

~~~js
const allowedFormats = new Set(['plain_text', 'html']);

function validateBodyInput(input) {
  if (typeof input.body !== 'string') {
    throw new Error('body must be a string');
  }

  if (!allowedFormats.has(input.bodyFormat)) {
    throw new Error('Unsupported body format');
  }

  if (input.bodyFormat === 'plain_text') {
    return { format: 'plain_text', value: input.body };
  }

  return { format: 'html', value: input.body };
}
~~~

This example only checks the data type contract. Rich HTML still requires a sanitizer, size limits, and business authorization; a format enum is not proof that the content is safe.

## 3. Render Plain Text as Text

When data only needs to be displayed, place it into a text node. In the browser, `textContent` does not ask the HTML parser to interpret the string:

~~~js
const message = document.createElement('p');
message.textContent = record.commentText;
commentContainer.append(message);
~~~

If the value contains `<img>` or `<script>`, the browser displays those characters as text. Do not use `innerHTML` merely because the string comes from a database or internal API:

~~~js
// Do not use for plain text.
message.innerHTML = record.commentText;
~~~

In server-side templates, keep auto-escaping enabled and pass variables into an HTML text context:

~~~html
<p class="comment">{{ commentText }}</p>
~~~

The template syntax is illustrative only; confirm that the actual engine auto-escapes in the HTML text context. Do not use `safe`, `raw`, triple braces, or helpers that disable escaping for text fields.

Other suitable APIs include `document.createTextNode`, `append`, `replaceChildren`, and the `value` property for input/textarea elements. If sample code or markup needs to be displayed, still use a text node; CSS such as `white-space: pre-wrap` can be added to preserve line breaks.

## 4. Rich HTML Requires a Parser-Based Sanitizer

When the product genuinely needs to allow user content formatting, define a small HTML subset and use a sanitizer that understands HTML syntax. The policy should list:

- Allowed tags, for example `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, `code`, `pre`, and `a`.
- Allowed attributes per tag, for example `href` and `title` on `a`.
- Allowed URL schemes and origins; reject executable schemes and out-of-policy destinations.
- Whether images, media, SVG, iframes, CSS, or embedded content are allowed.
- How to handle malformed markup, entities, namespaces, and nested content.
- Limits on bytes, depth, node count, text length, and sanitization time.

Do not write a sanitizer with regex or by merely stripping a few strings like `script`. HTML has complex parsing rules; a parser can recover malformed markup and interpret attributes in ways a text filter cannot predict.

Example with DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li',
    'blockquote', 'code', 'pre', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});

richContentContainer.innerHTML = cleanHtml;
~~~

This is an illustrative allowlist for a simple editor. A production configuration must validate URLs in `href`, use a maintained library version, and be tested. If the application has multiple types of rich content, create separate policies per feature instead of sharing one broad allowlist.

The sanitizer output is only suitable for an HTML fragment sink. Do not reuse `cleanHtml` as JavaScript, CSS, URL, SQL, or shell input. If the content needs to be displayed in another context, re-serialize or encode it for that context.

## 5. Sanitization and Output Encoding Do Different Jobs

Sanitization transforms HTML so that only policy-allowed structure remains. Output encoding keeps data in the role of text or a value within the target grammar. Both steps may appear in the same system, but they do not replace each other.

| Case | Handling |
|---|---|
| Plain text in HTML | `textContent` or HTML text auto-escaping |
| Plain text in JSON | JSON serializer |
| User-authored rich HTML | Allowlist-based HTML sanitizer, then render in an HTML fragment sink |
| URL in a link | Parse and allowlist scheme/origin, then handle properly in HTML attribute context |
| Data in JavaScript | Avoid embedding into source; use a JSON endpoint or appropriate serializer |
| Content in CSS | Do not accept arbitrary CSS; use fixed classes/tokens or a dedicated CSS parser |

HTML-escaping a string does not turn it into rich HTML. Conversely, an HTML sanitizer does not guarantee a string is safe if placed into a JavaScript string or a URL attribute. Always determine how the final parser will interpret the data.

## 6. Do Not HTML-Encode Text on Storage

A text value may be used in a web page, JSON API, email, report, or mobile app. If it is HTML-encoded upon receipt and stored that way, the data becomes coupled to one specific output format.

That can cause:

- Double-encoding when templates continue to escape already-encoded data.
- JSON APIs returning strings containing entities instead of the original business value.
- Search, comparison, and export behaving differently across systems.
- A consumer decoding entities and then inadvertently passing the result into raw HTML.

For plain text, store the string according to its semantics after the necessary parsing, canonicalization, and validation. Encode on output for each context. For rich HTML, store the HTML source or the sanitized result by deliberate design; record the policy version if reprocessing is needed when the sanitizer is updated.

Do not blindly decode HTML entities before rendering. If legacy data is already encoded, determine its origin and contract before migration; do not turn an entity-encoded string into markup and insert it into the DOM.

## 7. Markdown and Rich Text Editors Are Distinct Formats

Markdown is not safe HTML. A Markdown document may contain links, images, inline HTML, or extended syntax depending on the parser. If the product allows Markdown, declare `bodyFormat: markdown`, use an explicitly configured Markdown parser, and sanitize the output HTML before rendering.

Do not allow the same field to be treated sometimes as text, sometimes as Markdown, and sometimes as raw HTML based on guesswork. If a rich text editor outputs HTML, treat that HTML as untrusted data even if the editor has a toolbar and UI restrictions. Users can modify requests directly or submit data from another client.

Typical workflow:

1. Receive the declared format and verify usage permissions.
2. Enforce input size limits and validate metadata.
3. If Markdown, parse with the chosen configuration; if HTML, pass into the HTML sanitizer.
4. Sanitize the HTML fragment according to the feature's allowlist.
5. Store the source and policy metadata according to the product strategy.
6. When rendering, only use the pipeline output for the proper HTML fragment sink; if the policy changes, re-sanitize from the appropriate source.

## 8. Distinguish HTML Content from Uploaded HTML Files

An uploaded `.html` file is an active document capable of executing in the browser. The fact that a user calls it an "article" or "document" does not make the file harmless text. If the file is served from the same origin as the application, its content may execute with that origin's privileges depending on cookies, CSP, and how it is served.

For uploaded HTML files:

- Do not render directly within the application's primary origin.
- Prefer storing and serving as an attachment if users only need to download the file.
- If previewing is required, use a separate origin that does not share cookies or privileges with the main application.
- Apply strict CSP, sandboxing, and access controls to the preview.
- Do not rely on client-declared file extensions or MIME types to conclude a file is safe.
- If the product needs to extract content, parse in an isolated environment and output as text or sanitized rich HTML.

A rich HTML fragment processed by a sanitizer for embedding in a specific region of an application differs from a complete HTML file that may contain `head`, `script`, forms, base URLs, iframes, and external resources. Do not use the same policy for both cases.

## 9. Permissions and Limits for Rich Content

Permission to author content does not equate to permission to execute code. A user may be permitted to create articles or comments without being permitted to add scripts, arbitrary iframes, forms, or unrestricted CSS.

Separate permissions:

- Who is allowed to create or edit content.
- Who is allowed to choose text, Markdown, or HTML format.
- Who is allowed to use images/links or embed approved providers.
- Who is allowed to view content by tenant, group, or publication status.
- Who is allowed to modify sanitizer policies or provider configurations.

Enforce authorization on the server for every operation. Hiding the HTML format button in the UI is not sufficient to stop a client from sending `bodyFormat: html`. Restricting permissions reduces the attack surface but does not replace the sanitizer and output encoding.

## 10. Legacy Data, Caches, and Multiple Consumers

Rich content may be replicated to search indexes, caches, email previews, dashboards, exports, or other services. When the sanitizer policy changes, a record sanitized long ago may no longer meet the current policy.

Know clearly what each copy contains: original text/HTML source, sanitized HTML, or a serialized representation. Do not use the same field to store a mix of raw HTML, escaped text, and sanitized fragments without distinguishing metadata.

If a sanitizer bypass is discovered or the allowlist changes, evaluate re-sanitizing data from a trusted original source. If only the sanitized copy remains, do not automatically decode or assume the original content can be restored. Also check caches and indexes so stale content is not re-served after the primary record has been fixed.

## 11. Common Design Mistakes

| Wrong Practice | Risk | Proper Practice |
|---|---|---|
| Guessing HTML by looking for `<` | Sample text/code is misinterpreted as markup | Declare the format explicitly in the contract |
| Putting text into `innerHTML` | Text can become elements/attributes | Use `textContent` or template auto-escaping |
| Trusting HTML from a rich text editor | Client can submit markup outside the toolbar | Sanitize on the server using an allowlist |
| Allowlisting only tags, not checking attributes | `href`, `src`, `style`, or event handlers remain risky | Allowlist attributes and validate values by context |
| Using regex as an HTML sanitizer | Misses parser syntax and malformed markup | Use a maintained parser-based library |
| HTML-encoding all data on storage | Double-encoding and wrong semantics in other consumers | Store according to semantics, encode on output |
| Using a Markdown parser and rendering raw HTML | Markdown can generate dangerous links or HTML | Configure the parser and sanitize output HTML |
| Serving uploaded HTML files from the main origin | Active content can run in the application's origin | Serve as attachment or use an isolated preview origin |
| Trusting stored or cached data as safe | Legacy data may not satisfy the current policy | Protect all consumers and manage policy versions |

## 12. Testing the Distinction Between Text and HTML

Tests should verify both the input contract and the final DOM. Helpful test cases include:

- Plain text containing `<b>`, `&`, quotes, and tag-like strings must render verbatim.
- Valid HTML retains only tags and attributes in the allowlist.
- HTML with event handlers, disallowed URL schemes, styles, iframes, and `srcdoc` is stripped according to policy.
- Unsupported or mistyped formats are rejected; the server does not guess and fall back to HTML.
- A client sending `bodyFormat: html` without permission must be rejected.
- Markdown containing links, images, or inline HTML is processed through the parser and sanitizer in the proper pipeline.
- Uploaded `.html` files are not served directly from the main origin; previews use an isolated origin.
- Legacy data, caches, search indexes, dashboards, and admin pages render in the proper format.
- Test Unicode characters, entities, malformed markup, very long content, and deep nesting.

Inspect the DOM tree rather than only searching for substrings in the response. For text, confirm the data creates text nodes; for rich HTML, confirm only allowed elements/attributes exist and no out-of-policy URLs are present. Tests should exercise the actual server and client rendering paths.

## 13. Implementation Checklist

- [ ] Clearly distinguish `plain_text`, `markdown`, and `html` in the API/model contract if the product supports those formats.
- [ ] Do not guess the format from string content or arbitrary client-sent MIME types.
- [ ] Validate the format enum, usage permissions, and byte limits before processing.
- [ ] Render text using `textContent`, text nodes, or template auto-escaping.
- [ ] Use a parser-based sanitizer for rich HTML; allowlist tags, attributes, URLs, and embedded content.
- [ ] Pass sanitized fragments only into designated HTML fragment sinks.
- [ ] Do not use sanitizer output in place of encoding for JavaScript, CSS, URL, JSON, or shell contexts.
- [ ] Store text according to semantics; manage source and policy versions for rich HTML.
- [ ] Parse Markdown in a dedicated pipeline and sanitize the resulting HTML.
- [ ] Distinguish rich HTML fragments from uploaded HTML files; serve active files as attachments or from an isolated origin.
- [ ] Enforce authorization for format selection, authoring actions, and viewing scope.
- [ ] Review caches, indexes, dashboards, email previews, and all data consumers.
- [ ] Test markup-like text, malicious HTML, invalid formats, unauthorized format requests, and legacy data.

Plain text is data meant to be displayed verbatim; user-authored HTML is a structure that must be parsed and constrained by policy. Represent content types explicitly, render text with text APIs, sanitize rich HTML with a dedicated library, and isolate uploaded HTML files. When the data contract and rendering sinks are consistent, the application preserves formatting functionality without turning user content into unintended executable code.
